#include <stdio.h>

int main()
{
    int n, sum = 0, i;
    printf("Enter number : \n");
    scanf("%d", &n);
    for (i = 0; i < n + 1; i++)
    {
        sum = sum + i;
        if (i == 50)
        {
            break;
        }
    }
    printf("Your total number is : %d \n", i);

    return 0;
}