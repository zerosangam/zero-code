#include <stdio.h>

int main()
{
    int a, b, c;
    float tax1, tax2;
    printf("Enter your total salary : \n");
    scanf("%d", &a);
    if (a >= 0 && a!=0)
    {
        if (a <= 200000)
        {
            printf("No tax paying \n");
        }
        else if (a >= 200001 && a <= 500000)
        {
            b = a - 200000;
            tax1 = (b * 20) / 100;
            printf("paing your tax : %.2f\n", tax1);
        }
        else if (a >= 500001 && a <= 1000000)
        {
            b = a - 200000;
            tax1 = (b * 20) / 100;
            c = a - 500000;
            tax2 = (c * 50) / 100 + tax1;
            printf("paing your tax : %.2f\n", tax2);
        }
    }
    else
        printf("only enter positive number : \n");
    return 0;
}