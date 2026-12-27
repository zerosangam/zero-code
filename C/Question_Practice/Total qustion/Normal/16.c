#include <stdio.h>

int main()
{
    int n, sum = 0;
    printf("Enter number : \n");
    scanf("%d", &n);
    for (int i = 0; i < n + 1; i++)
    {
        sum = sum + i;
    }
    printf("Your total number is : %d \n", sum);

    return 0;
}