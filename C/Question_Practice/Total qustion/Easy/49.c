#include <stdio.h>

int main()
{
    int a;
    printf("Enter a number for squre table : \n");
    scanf("%d", &a);
    for (int i = 1; i <=a; i++)
    {
        printf("%d = %d \n",i,i*i);
    }
    

    return 0;
}